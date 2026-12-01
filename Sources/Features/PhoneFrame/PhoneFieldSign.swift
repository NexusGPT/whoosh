import SwiftUI

/// A sign of the field with its own act and id (drawn `.fi`, 22, the bar's sign colour): the second sign a screen gives (`PhoneKeySet.fieldSign`),
/// drawn before the microphone, in the button form and the typing form alike.
struct PhoneFieldSign: View {
    let key: PhoneKey

    var body: some View {
        Button(action: key.press) {
            // in the drawn box (look S1 `.fi svg{width:22px;height:22px}`): the board's own outline when the key names one (PhoneSigns),
            // else the system's symbol by the sign rule (PhoneSign: the board's ink and line)
            Group {
                if PhoneSigns.isDrawn(key.symbol) { PhoneDrawnSign(name: key.symbol, size: PhoneSign.fieldBox) }
                else { Image(systemName: key.symbol).phoneSign(PhoneSign.fieldBox, fit: key.symbol) }
            }
            .phoneSignBox(key.id)
            .foregroundStyle(WhooshPalette.label)
            .frame(width: PhoneMetrics.fieldMic, height: PhoneMetrics.fieldMic)
            .frame(width: PhoneMetrics.fieldMic, height: PhoneMetrics.barButton)
            // unit K3.3: 48 wide on the 22 drawn (was 22), toward the field only, so 44 stay its own beside the microphone's grown lead
            .padding(.leading, PhoneMetrics.signHitLead).contentShape(Rectangle()).padding(.leading, -PhoneMetrics.signHitLead)
        }
        .buttonStyle(PressStyle())
        .accessibilityLabel(Words.text(key.word))
        .whooshAx(key.id)
    }
}
