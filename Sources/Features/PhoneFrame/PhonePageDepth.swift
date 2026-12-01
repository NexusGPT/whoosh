import SwiftUI

/// Depth for the stack's push (the lead's item of 17:4x on the film a1: the arriving page slid in with a plain hard edge, no depth): each pushed
/// page stands on its own ground with the Mac's lift shadow round it (WhooshGlass.Lift: its colour and blur), seen at its leading edge while it
/// slides over the page under it; the page under the top takes a slight dim (WhooshGlass.shadow), in the push's time (PhoneFrameMotion.push).
/// At rest nothing shows: the shadow stands outside the screen and the dimmed page is covered. Reduce Motion: the dim cuts.
struct PhonePageDepth: ViewModifier {
    let ground: Color
    let onTop: Bool
    @Environment(\.colorScheme) private var scheme
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    func body(content: Content) -> some View {
        content
            .background {
                Rectangle().fill(ground)
                    .shadow(color: WhooshGlass.Lift.shadow.color(scheme), radius: swiftUIShadowRadius(cssBlur: WhooshGlass.Lift.shadowBlur(scheme)))
                    .ignoresSafeArea(.container, edges: .all)
            }
            .overlay {
                Rectangle().fill(WhooshGlass.shadow).opacity(onTop || DuoLineOpenStack.undimmed ? 0 : 1)   // M2: no dim under the stack's line open
                    .ignoresSafeArea(.container, edges: .all)
                    .allowsHitTesting(false)
                    .animation(reduceMotion ? nil : PhoneFrameMotion.push, value: onTop)
            }
    }
}

extension View {
    /// A pushed page's depth (PhonePageDepth): its ground with the lift shadow, and the dim while another page stands over it.
    func phonePageDepth(ground: Color, onTop: Bool) -> some View { modifier(PhonePageDepth(ground: ground, onTop: onTop)) }
}
