import SwiftUI

/// Screen 1's aurora glow (g0.mjs frame 1, brand.css `.au`): four soft clouds of 7 pt dots in the send wave's four colours, behind the medallion
/// and the welcome card. The colours are the Mac's (FirstStartLook.aurora, from SendWaveScheme), the dot grid the Mac's (FirstStartDotMask), the
/// strength the Mac's (FirstStartLook.glow, dotRadius). Drawn once, never per frame. It is placed UNDER the card (the card's background, below
/// its opaque ground), never above it: no dot may lie on a card or a word (checked on the app's own picture: IP-quickstart-1.glow-under-card).
struct WelcomeAuroraGlow: View {
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let dark = scheme == .dark
        let colours = FirstStartLook.aurora
        ZStack {
            ForEach(Array(WelcomeMetrics.glowSpots.enumerated()), id: \.offset) { i, spot in
                Rectangle().fill(colours[i % colours.count])
                    .mask(FirstStartDotMask(radius: dark ? FirstStartLook.dotRadius.dark : FirstStartLook.dotRadius.light))
                    .mask(RadialGradient(stops: WelcomeMetrics.glowFade, center: .center, startRadius: 0, endRadius: spot.size / 2))
                    .frame(width: spot.size, height: spot.size)
                    .offset(x: spot.x, y: spot.y)
            }
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}

/// Steps 2 to 9's ground pattern (g0.mjs `qs` puts `glowDots` in `.cwrap`, behind the coach card; brand.css `.au`, `.cwrap .au{opacity:.8}`): the
/// same four dot clouds as screen 1, anchored at the card's top-left corner, so they rise from behind the card into the room above it. The card
/// is opaque and the sample lines stand above the clouds: no text sits on the dots.
struct WelcomeCoachGlow: View {
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let dark = scheme == .dark
        let colours = FirstStartLook.aurora
        ZStack(alignment: .topLeading) {
            ForEach(Array(WelcomeMetrics.coachGlowSpots.enumerated()), id: \.offset) { i, spot in
                Rectangle().fill(colours[i % colours.count])
                    .mask(FirstStartDotMask(radius: dark ? FirstStartLook.dotRadius.dark : FirstStartLook.dotRadius.light))
                    .mask(RadialGradient(stops: WelcomeMetrics.glowFade, center: .center, startRadius: 0, endRadius: spot.size / 2))
                    .frame(width: spot.size, height: spot.size)
                    .offset(x: spot.x, y: spot.y)
            }
        }
        .opacity(WelcomeMetrics.coachGlowOpacity)
        .allowsHitTesting(false)
        .accessibilityHidden(true)
        .whooshAx("iphone-welcome.glow")
    }
}

/// The quick start's ONE ground, under every step and outside the part that changes (WelcomeStepHost): the veil over the real inbox on steps 1
/// and 6 (g0.mjs frames 1, 6 `inbox + veil`), the stage colour on the coach steps (brand.css `.qs{background:var(--stage)}`), the list's paper on
/// the scan screens. One rectangle whose colour eases (the root's step animation), so no frame of a step change shows the inbox unveiled.
struct WelcomeStepGround: View {
    let step: WelcomeStep
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        // r7 R5.2 (lead, 24 Nov; the owner): the veil's colour is 82 %
        // (FirstStartLook.veil), so on steps 1 and 6 the blurred inbox rows under the quick start stood through it as blurred lines of text.
        // An opaque stage ground under the one rectangle: no word of the screen under the quick start shows on any step. The rectangle
        // keeps its eased colour (the veil's tint on 1 and 6). The lift (WelcomeLift) still uncovers the real inbox at the end.
        Rectangle().fill(colour)
            .background(FirstStartLook.stage.color(scheme))   // R5.2: an opaque ground under the veil
            .ignoresSafeArea().allowsHitTesting(false).accessibilityHidden(true)
            .whooshAx("iphone-welcome.ground")
    }

    static func word(_ step: WelcomeStep) -> String {
        if WelcomePhoneRoot.veiled(step) { return "veil" }
        switch step {
        case .scanning, .refused, .arriving: return "paper"
        default: return "stage"
        }
    }

    private var colour: Color {
        switch Self.word(step) {
        case "veil": FirstStartLook.veil.color(scheme)
        case "paper": PhoneGround.list(scheme)
        default: FirstStartLook.stage.color(scheme)
        }
    }
}
