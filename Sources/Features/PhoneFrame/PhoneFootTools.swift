import SwiftUI

/// THE CLOSED DUO'S TOOLS BAR (lead, 20 Nov, drawings D3 and D4 of docs/design/boards/iphone-duo-device-r1, at the real device's measures):
/// a part puts its tools in the foot row IN PLACE OF the field (`PhoneKeySlot.footTool`; the reply: Write a draft, attach, dictate), in the
/// field's own box (54 high, the closed Duo field's insets and glass: PhoneOwnFoot), raised 8 above the keyboard while it is up and at its
/// rest place when it is down: one place in both states. `.rbar{padding:0 10px 0 18px;gap:2px}`: the first tool its sign and its word in the
/// accent at the leading end (`.rw`: sign 21, gap 8, 16 at 500), the others 44 squares at the trailing end (`.fi`, sign 22, the bar's sign
/// ink `--baric`, the Mac's label). Each tool is its own button running its key's act, the same act as the socket's click of its id
/// (PhoneKeySet.pressable), and serves its box (`foot_tools`, `foot_tool_frames` on the state row).
struct PhoneFootTools: View {
    let tools: [PhoneKey]

    var body: some View {
        HStack(spacing: WhooshSpacing.s2) {
            if let first = tools.first {
                Button(action: first.press) {
                    HStack(spacing: WhooshSpacing.s8) {
                        sign(first, size: PhoneMetrics.footToolWordSign)
                        Text(Words.text(first.word)).phoneText(PhoneType.footToolWord).lineLimit(1).truncationMode(.tail)
                    }
                    .foregroundStyle(WhooshPalette.accent)
                    .frame(maxHeight: .infinity).contentShape(Rectangle())
                }
                .buttonStyle(PressStyle()).accessibilityLabel(Words.text(first.word)).whooshAx(first.id).phoneToolBox(first.id)
            }
            Spacer(minLength: 0)
            ForEach(Array(tools.dropFirst()), id: \.id) { tool in
                Button(action: tool.press) {
                    sign(tool, size: PhoneMetrics.footToolSign).foregroundStyle(WhooshPalette.label)
                        .frame(width: PhoneMetrics.capCell, height: PhoneMetrics.capCell).contentShape(Rectangle())
                }
                .buttonStyle(PressStyle()).accessibilityLabel(Words.text(tool.word)).whooshAx(tool.id).phoneToolBox(tool.id)
            }
        }
        .padding(.leading, PhoneMetrics.footToolsLead).padding(.trailing, PhoneMetrics.footToolsTrail)
        .frame(maxWidth: .infinity).frame(height: PhoneMetrics.duoFieldHeight)
        .phoneKeyGlass(foot: false, in: Capsule())
    }

    /// A tool's sign: the board's own drawn sign (the spark) or the system symbol, at the drawn size.
    @ViewBuilder private func sign(_ key: PhoneKey, size: CGFloat) -> some View {
        if PhoneSigns.isDrawn(key.symbol) { PhoneDrawnSign(name: key.symbol, size: size) }
        else { Image(systemName: key.symbol).phoneSign(size, fit: key.symbol).frame(width: size, height: size) }   // the sign rule (PhoneSign)
    }
}

private extension View {
    /// The tool's own box for the state row (`foot_tool_frames`), as a key's.
    func phoneToolBox(_ id: String) -> some View {
        phoneKeyBox(id)
    }
}

/// The tools bar's drawn numbers (iphone-duo-device-r1 make.py `.rbar`), beside the frame's metrics.
extension PhoneMetrics {
    static let footToolsLead: CGFloat = 18      // `.rbar{padding:0 10px 0 18px}`
    static let footToolsTrail: CGFloat = 10
    static let footToolWordSign: CGFloat = 21   // `.rbar .rw svg{width:21px;height:21px}`
    static let footToolSign: CGFloat = 22       // `.rbar .fi svg{width:22px;height:22px}`, in a 44 square (capCell)
}

