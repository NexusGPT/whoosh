import SwiftUI

/// THE REPLY'S THREE TOOLS AS ONE CAPSULE IN ITS PANE (the lead's ruling D2-R2, final, 24 Nov): on the opened Duo with the keyboard up the column
/// keeps the closed screen's first-key place and holds Cancel and Send only, so the AI mark, the paper clip and the microphone stand together
/// as ONE horizontal capsule at the foot of the reply's pane, at its trailing side, right above the keyboard (the page ends on the keyboard's
/// top: PhoneCoverHost; the app is cut at the top of the frame's foot box, so ReplyPhoneScreen.paneTools lifts it over that box, unit D3 F1). The frame's own capsule and sizes: its glass (`phoneKeyGlass`), its cap's cell and pads (PhoneMetrics.capCell,
/// capPad), the foot tools' sign size; the first tool's sign in the accent (`PhoneKey.tone`). Each key keeps its id, its act and its press
/// (PhoneKey.press, the socket's door is the set's `pressable`), and reports its box as the column's keys do (`phoneKeyBox`). This differs from
/// drawing O2, where the three tools stand in the column under Send: by the ruling, the column's place comes first.
struct ReplyPhonePaneTools: View {
    let tools: [PhoneKey]

    var body: some View {
        HStack(spacing: 0) {
            ForEach(tools, id: \.id) { tool in
                Button(action: tool.press) {
                    sign(tool).foregroundStyle(tool.tone == .accent ? WhooshPalette.accent : WhooshPalette.label)
                        .frame(width: PhoneMetrics.capCell, height: PhoneMetrics.capCell).contentShape(Rectangle())
                }
                .buttonStyle(PressStyle()).accessibilityLabel(Words.text(tool.word)).whooshAx(tool.id).phoneKeyBox(tool.id)
            }
        }
        .padding(.horizontal, PhoneMetrics.capPad).padding(.vertical, PhoneMetrics.capPad)
        .phoneKeyGlass(foot: false, in: Capsule())
        .accessibilityElement(children: .contain)
        // M2.17, one name per thing: the capsule is named by the cap its own keys carry (the new message's "composer-tools", the reply's
        // "reply-tools"); the reply's name when no key carries one
        .whooshAx(tools.lazy.compactMap(\.cap).first ?? ReplyPhoneKeys.toolsCap)
    }

    /// A tool's sign: the board's own drawn sign (the spark) or the system symbol, at the foot tools' size (PhoneFootTools).
    @ViewBuilder private func sign(_ key: PhoneKey) -> some View {
        if PhoneSigns.isDrawn(key.symbol) { PhoneDrawnSign(name: key.symbol, size: PhoneMetrics.footToolSign) }
        else { Image(systemName: key.symbol).phoneSign(PhoneMetrics.footToolSign, fit: key.symbol).frame(width: PhoneMetrics.footToolSign, height: PhoneMetrics.footToolSign) }
    }
}
