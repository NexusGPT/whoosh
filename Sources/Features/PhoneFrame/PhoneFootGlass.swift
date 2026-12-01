import SwiftUI

/// The phone's foot keys and field (look S1, index.html `.bb{width:60px;height:60px;border-radius:30px}`, `.fld{height:60px;border-radius:30px}`,
/// `.s1 .bb,.s1 .fld{backdrop-filter:blur(16px) saturate(180%)}`, `--glass:rgba(255,255,255,.88)`, `--barsh:0 8px 28px rgba(0,0,0,.13),inset 0 0
/// 0 1px rgba(0,0,0,.06)`): a frosted ground of the page's white at 88 % over the system's thin blur, the 1 pt ring at 6 % inside, a soft shadow
/// 8 down and 28 wide. Not the system's Liquid Glass (its rim read as a ring beside the mock-up, lead's measure of 20 Nov). The closed Duo's
/// column keys keep their own rule (duo.css `.k>i`, 52, the system's glass).
struct PhoneFootGlass<S: InsettableShape>: ViewModifier {
    let shape: S
    @Environment(\.colorScheme) private var scheme

    func body(content: Content) -> some View {
        content
            .background {
                shape.fill(WhooshPalette.background.opacity(PhoneMetrics.footGlassOpacity))
                    .background(.ultraThinMaterial, in: shape)
            }
            .overlay { shape.strokeBorder(WhooshGlass.hairline, lineWidth: WhooshMetrics.separator) }
            .shadow(color: WhooshGlass.shadow.color(scheme), radius: swiftUIShadowRadius(cssBlur: PhoneMetrics.footShadowBlur), y: PhoneMetrics.footShadowY)
    }
}

extension View {
    /// The phone foot's glass (`foot`), or the frame's other glass (the closed Duo's column and foot: the system's).
    @ViewBuilder func phoneKeyGlass<S: InsettableShape>(foot: Bool, in shape: S) -> some View {
        if foot { modifier(PhoneFootGlass(shape: shape)) } else { whooshGlass(in: shape) }
    }
}

/// The phone foot's drawn sizes (look S1 `.bb`, `.fld`, `--glass`, `--barsh`), beside the frame's metrics.
extension PhoneMetrics {
    static let footKey: CGFloat = 60
    /// The phone's foot bar above the home area's line: looks.css `.bar{position:absolute;left:10px;right:10px;bottom:42px;height:60px}`, drawn
    /// on the 874 screen whose home area is 34: 42 - 34 = 8 (the 15:4x pairs 001 and 020: built on the line, 7 low).
    static let footAboveSafe = CGFloat(WhooshConstants.PHONE_FOOT_ABOVE_SAFE_PT)
    static let footGlassOpacity = 0.88
    static let footShadowBlur: CGFloat = 28
    static let footShadowY: CGFloat = 8
}
