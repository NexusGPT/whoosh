import SwiftUI

/// One calm full screen: the app's glass mark, one title, one line, and at the foot the one main button (and a quiet second action).
/// Paper-white ground; nothing floats here except what the step puts at the foot.
struct WelcomeStepFrame<Art: View, Foot: View>: View {
    let title: String
    let line: String
    let art: Art
    let foot: Foot
    /// A list that takes the space between the line and the foot (the arriving step); nil leaves that space empty.
    let middle: AnyView?
    /// Screen 6a's camera ground (brand.css `.camfull`): a soft light at the frame's height fading to the dark ground, in the app's own dark tokens.
    let camera: Bool
    @Environment(\.colorScheme) private var scheme

    init(title: String, line: String, middle: AnyView? = nil, camera: Bool = false, @ViewBuilder art: () -> Art, @ViewBuilder foot: () -> Foot) {
        self.title = title
        self.line = line
        self.middle = middle
        self.camera = camera
        self.art = art()
        self.foot = foot()
    }

    var body: some View {
        ZStack {
            if camera {
                RadialGradient(colors: [WhooshPalette.panel.color(scheme), PhoneGround.list(scheme)], center: WelcomeMetrics.cameraLight,
                               startRadius: 0, endRadius: WelcomeMetrics.cameraLightReach).ignoresSafeArea()
            }   // else the quick start's one ground (WelcomeStepGround), drawn by the host under every step
            if camera { cameraOrder } else {
            VStack(spacing: 0) {
                Spacer(minLength: middle == nil ? WhooshSpacing.s32 : WhooshSpacing.s16)
                art.accessibilityHidden(true)
                VStack(spacing: WhooshSpacing.s8) {
                    Text(title).phoneText(PhoneType.largeTitle).foregroundStyle(WhooshPalette.label)
                        .multilineTextAlignment(.center).accessibilityAddTraits(.isHeader)
                        .accessibilityIdentifier("iphone-welcome.title")
                    Text(line).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.secondaryLabel)
                        .multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
                        .contentTransition(.numericText())
                        .accessibilityIdentifier("iphone-welcome.line")
                }
                .padding(.top, WelcomeMetrics.blockGap * 2)
                .padding(.horizontal, PhoneMetrics.gutter + WhooshSpacing.s8)
                .frame(maxWidth: WelcomeMetrics.contentMaxWidth)
                if let middle {
                    middle.frame(maxWidth: WelcomeMetrics.contentMaxWidth, maxHeight: .infinity).padding(.top, WhooshSpacing.s16)
                } else {
                    Spacer(minLength: WhooshSpacing.s32)
                }
                VStack(spacing: WhooshSpacing.s4) { foot }
                    .padding(.horizontal, PhoneMetrics.gutter)
                    .padding(.bottom, WelcomeMetrics.footBottom)
                    .frame(maxWidth: WelcomeMetrics.contentMaxWidth)
            }
            .frame(maxWidth: .infinity)
            }
        }
    }

    /// 6a as drawn (g0.mjs:60, brand.css:68 `.camt`): the title (23, `.camt h5`) and its line at the top (`top:92px`), the frame in the middle
    /// (`top:250px;height:260px`, centred), the hold line and the note at 540, the two keys at the foot (`.under{bottom:40px;left:14px;right:14px}`).
    /// Each room is a Spacer that takes the drawn height when the screen has it, less on a shorter screen.
    private var cameraOrder: some View {
        VStack(spacing: 0) {
            Spacer(minLength: WhooshSpacing.s16).frame(maxHeight: WelcomeMetrics.camTitleTop).layoutPriority(1)
            VStack(spacing: WhooshSpacing.s8) {
                Text(title).phoneText(WelcomeMetrics.coachTitle).foregroundStyle(WhooshPalette.label)
                    .multilineTextAlignment(.center).accessibilityAddTraits(.isHeader).accessibilityIdentifier("iphone-welcome.title")
                Text(line).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
                    .multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("iphone-welcome.line")
            }
            .padding(.horizontal, WelcomeMetrics.camTextInset)
            Spacer(minLength: WhooshSpacing.s16).frame(maxHeight: WelcomeMetrics.camFrameAbove).layoutPriority(1)
            art.accessibilityHidden(true)
            Spacer(minLength: WhooshSpacing.s16).frame(maxHeight: WelcomeMetrics.camFrameBelow).layoutPriority(1)
            VStack(spacing: 0) { foot }
                .padding(.horizontal, WelcomeMetrics.camFootInset).padding(.bottom, WelcomeMetrics.camFootBottom)
        }
        .frame(maxWidth: WelcomeMetrics.contentMaxWidth)
        .frame(maxWidth: .infinity)
    }
}

/// The one main button: a filled capsule at the foot. The press compresses it the same frame (PressStyle).
struct WelcomeMainButton: View {
    let control: WelcomeControl
    var enabled = true
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            // brand.css `.btn{height:52px;border-radius:16px;background:var(--sel);color:#fff;font-weight:600;font-size:17px}`
            Text(Words.text(control.label)).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.onAccent)
                .frame(maxWidth: .infinity).frame(height: WelcomeMetrics.mainButton)
                .background(RoundedRectangle(cornerRadius: WelcomeMetrics.mainRadius, style: .continuous).fill(WhooshPalette.selection))
                .contentShape(RoundedRectangle(cornerRadius: WelcomeMetrics.mainRadius, style: .continuous))
        }
        .buttonStyle(PressStyle()).disabled(PhoneTouchRecord.shut("welcome-step-off", !enabled)).opacity(enabled ? 1 : 0.4)
        .whooshAx(control.ax)   // measurable (same id): the check reads Continue's box (lead r11)
    }
}

/// The quiet second action under the main button: words only, 44 pt tall.
struct WelcomeTextButton: View {
    let control: WelcomeControl
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Text(Words.text(control.label)).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.selection)   // kit.css:33 `.btn` 600 17
                .frame(maxWidth: .infinity).frame(height: WelcomeMetrics.textButton)
                .contentShape(Rectangle())
        }
        .buttonStyle(PressStyle())
        .accessibilityIdentifier(control.ax)
    }
}

/// The four corner brackets of the viewfinder.
struct WelcomeBrackets: Shape {
    func path(in r: CGRect) -> Path {
        let l = WelcomeMetrics.frameBracket, c = WelcomeMetrics.frameRadius
        var p = Path()
        p.move(to: CGPoint(x: r.minX, y: r.minY + l)); p.addLine(to: CGPoint(x: r.minX, y: r.minY + c))
        p.addQuadCurve(to: CGPoint(x: r.minX + c, y: r.minY), control: CGPoint(x: r.minX, y: r.minY)); p.addLine(to: CGPoint(x: r.minX + l, y: r.minY))
        p.move(to: CGPoint(x: r.maxX - l, y: r.minY)); p.addLine(to: CGPoint(x: r.maxX - c, y: r.minY))
        p.addQuadCurve(to: CGPoint(x: r.maxX, y: r.minY + c), control: CGPoint(x: r.maxX, y: r.minY)); p.addLine(to: CGPoint(x: r.maxX, y: r.minY + l))
        p.move(to: CGPoint(x: r.maxX, y: r.maxY - l)); p.addLine(to: CGPoint(x: r.maxX, y: r.maxY - c))
        p.addQuadCurve(to: CGPoint(x: r.maxX - c, y: r.maxY), control: CGPoint(x: r.maxX, y: r.maxY)); p.addLine(to: CGPoint(x: r.maxX - l, y: r.maxY))
        p.move(to: CGPoint(x: r.minX + l, y: r.maxY)); p.addLine(to: CGPoint(x: r.minX + c, y: r.maxY))
        p.addQuadCurve(to: CGPoint(x: r.minX, y: r.maxY - c), control: CGPoint(x: r.minX, y: r.maxY)); p.addLine(to: CGPoint(x: r.minX, y: r.maxY - l))
        return p
    }
}
