import SwiftUI

/// The step on screen. One small view per step; the words are the catalogue's (`Words.text`), the controls come from `WelcomeControls`.
struct WelcomeStepHost: View {
    let flow: WelcomePhoneFlow
    let m: AppModel

    /// ONE ground for the whole quick start, drawn OUTSIDE the part that changes with the step (lead, 20 Nov, filmed: the ground had left with
    /// each step, so the bare inbox flashed for two frames at every step change). It never leaves between steps; only its colour eases.
    var body: some View {
        ZStack {
            WelcomeStepGround(step: flow.step)
            steps
        }
        .modifier(WelcomeWordGuard(m: m))
    }

    private var steps: some View {
        Group {
            switch flow.step {
            case .first: WelcomeFirstStep(flow: flow, m: m)
            case .search, .swipes, .labels, .privacy, .ai, .replies, .notify: WelcomeCoachScreen(flow: flow, m: m)
            case .account: WelcomeAccountStep(flow: flow, m: m)
            case .scanning: WelcomeScanStep(flow: flow, m: m)
            case .refused: refused
            case .arriving: WelcomeArrivingStep(flow: flow, m: m)
            case .done: EmptyView()
            }
        }
        // the coach steps share ONE identity: from one coach step to the next nothing here leaves (the card and the stage change inside
        // WelcomeCoachScreen); a change to or from step 1, 6 or a scan screen cross-fades the whole step over the one ground
        .id(WelcomeCoachContent.isCoach(flow.step) ? "coach" : flow.step.rawValue)
        .transition(.opacity)
    }

    /// 6a's refusal, in words, as built (the scan path stays as it was; owner, 19 Nov 2026).
    private var refused: some View {
        WelcomeStepFrame(title: WelcomePhoneWords.codeFailed, line: flow.refusal?.words ?? "",
                         art: { WelcomeMark() },
                         foot: {
            WelcomeMainButton(control: WelcomeControls.scanAgain) { flow.start() }
            WelcomeTextButton(control: WelcomeControls.noMac) { flow.noMacYet() }
        })
    }
}

/// Step 1 (g0.mjs frame 1): the real inbox under the veil, the aurora glow behind the medallion, the opaque welcome card with "Welcome to /
/// Whoosh", the line, the dots, then Skip and Continue.
struct WelcomeFirstStep: View {
    let flow: WelcomePhoneFlow
    let m: AppModel

    private var stepOf: some View {
        Text(WelcomePhoneWords.stepOf(1)).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.tertiaryLabel)   // g0.mjs:54 `em` in `var(--glyph3)`
            .lineLimit(1).fixedSize(horizontal: true, vertical: false).accessibilityIdentifier("iphone-welcome.step-of")
    }

    var body: some View {
        ZStack {
            VStack(spacing: 0) {
                // placed from the screen's top, as drawn (g0.mjs frame 1: `.medal{position:absolute}` at `top:266px`, `.wcard` at `top:320px`, both
                // in the 402 x 874 screen, status bar included): the room above the mark is 266 when the screen holds it (priority: it is served
                // first), less on a shorter screen, and the room under the card takes the rest (lead, 20:38 build: the card stood 6 high, centred)
                Spacer(minLength: WhooshSpacing.s32).frame(maxHeight: WelcomeMetrics.welcomeMarkTop).layoutPriority(1)
                // the medal half over the card (g0.mjs frame 1: the medal `top:266px`, the card `top:320px`, `.wcard{padding-top:76px}`). The mark
                // ALONE stands above the card; the glow is a layer UNDER the card (its background below the card's own ground), centred on the
                // mark's place (the card's top edge), so no dot lies on the card or on a word (owner's rule; round 30: the glow had been the mark's
                // background, lifted above the card with it, and its dots covered "Welcome to" and "Whoosh")
                WelcomeMark()
                    .accessibilityHidden(true).zIndex(1).padding(.bottom, -WelcomeMetrics.markSize / 2)
                VStack(spacing: WhooshSpacing.s8) {   // `.wcard h4` margin-bottom 8: the title to the line
                    // the title block (brand.css `.wcard{padding-top:76px}`, `.wcard h4{margin-top:2px}`, line 34/1.1): "Welcome to" 76 under the
                    // card's top, "Whoosh" 2 under it on a 37.4 line (built 38 to "Whoosh", drawn 29: the gap was s8 and the font's own taller line)
                    VStack(spacing: WelcomeMetrics.kickerToTitle) {
                        Text(WelcomePhoneWords.welcomeKicker).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.secondaryLabel)   // `.wcard small` 13 600
                            .padding(.top, WelcomeMetrics.welcomeCardTop - WelcomeMetrics.cardPad)
                        Text(verbatim: FirstStartWords.appName).phoneText(WelcomeMetrics.welcomeTitle).foregroundStyle(WhooshPalette.label)   // `.wcard h4` 700 34/1.1, -0.8
                            .padding(.vertical, -WelcomeMetrics.welcomeTitleTrim)
                            .accessibilityAddTraits(.isHeader).whooshAx("iphone-welcome.title")
                    }
                    Text(WelcomePhoneWords.welcomeBody).phoneText(WelcomeMetrics.coachBody).foregroundStyle(WhooshPalette.secondaryLabel)   // `.wcard p` 15.5/1.42
                        .multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true).frame(maxWidth: WelcomeMetrics.welcomeBodyWidth)
                        .accessibilityIdentifier("iphone-welcome.line")
                    WelcomeDots(n: 1, pill: true)   // drawn on a pale capsule of the selection's tint (the lead's measure of frame 1)
                        .padding(.horizontal, WhooshSpacing.s12).padding(.vertical, WhooshSpacing.s8)
                        .background(Capsule().fill(WhooshPalette.mine))
                        .padding(.top, WhooshSpacing.s16)
                    // g0.mjs:54 `.fsb`: "Step 1 of 10" at the LEFT of the keys' line (`em` first, `.g{margin-left:auto}` pushes Skip right).
                    // When the line cannot hold all three on one line, the words go on their own line above the keys: no key's word is ever
                    // broken, and the step's words are never cut either (`.fsb em{white-space:nowrap}`).
                    ViewThatFits(in: .horizontal) {
                        HStack(spacing: WhooshSpacing.s8) { stepOf; WelcomeFootKeys(flow: flow, m: m) }
                        VStack(alignment: .leading, spacing: WhooshSpacing.s8) { stepOf; WelcomeFootKeys(flow: flow, m: m) }
                    }
                    .padding(.top, WhooshSpacing.s8)
                }
                .padding([.top, .horizontal], WelcomeMetrics.cardPad).padding(.bottom, WelcomeMetrics.welcomeCardFoot)
                .background(WelcomeCardGround())
                .background(alignment: .top) { WelcomeAuroraGlow().frame(height: 0).accessibilityHidden(true) }   // UNDER the card's ground, centred on its top edge
                // its own probe id: the coach card is `iphone-welcome.card`; one id on the two cards answered step 1's frame on the first
                // arrival at step 2 (run local20: step 2's "card" foot 198 above the screen's, no keyboard under it)
                .accessibilityElement(children: .contain).whooshAx("iphone-welcome.welcome-card")
                .padding(.horizontal, WelcomeMetrics.welcomeCardInset)
                .frame(maxWidth: WelcomeMetrics.welcomeCardWidth + 2 * WelcomeMetrics.welcomeCardInset)   // the phone's drawn width, centred on a wider space
                Spacer(minLength: WhooshSpacing.s32)
            }
            .frame(maxWidth: .infinity)
            .ignoresSafeArea(.container, edges: .top)   // the drawing's 266 counts from the screen's top edge
        }
    }
}

/// A plain line under a coach card's body (step 2's "The field at the foot opens search from anywhere").
struct WelcomeExtraLine: View {
    let text: String
    var body: some View { Text(text).phoneText(WelcomeMetrics.actText).foregroundStyle(WhooshPalette.secondaryLabel).fixedSize(horizontal: false, vertical: true) }   // `.cx{font-size:14px;color:var(--ink2)}`
}

/// Step 4's legend: 1 your rules, 2 the model (brand.css `.leg{gap:10px;font-size:14.5px;color:var(--ink2);margin-top:8px}`,
/// `.leg b{width:22px;height:22px;border-radius:50%;background:var(--chip);color:var(--ink2);font-size:12px;font-weight:600}`, `.leg u{color:var(--ink)}`):
/// the number in a grey disc, the name in the first ink, "·" and the rest in the second, wrapping under the name.
struct WelcomeLabelsLegend: View {
    var body: some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s8) {
            row("1", FirstStartWords.yourRules, FirstStartWords.youWriteThem)
            row("2", WelcomePhoneWords.modelLegend, FirstStartWords.whenNoRule)
        }
        .padding(.top, WhooshSpacing.s8)   // the first `.leg{margin-top:8px}` under the `.cx` 12
    }

    private func row(_ n: String, _ what: String, _ how: String) -> some View {
        HStack(alignment: .center, spacing: WhooshSpacing.s10) {
            Text(verbatim: n).phoneText(WelcomeMetrics.legendNumber).foregroundStyle(WhooshPalette.secondaryLabel)
                .frame(width: WelcomeMetrics.legendDisc, height: WelcomeMetrics.legendDisc).background(Circle().fill(WhooshPalette.fill))
            (Text(what).foregroundStyle(WhooshPalette.label) + Text(verbatim: " · ").foregroundStyle(WhooshPalette.secondaryLabel)
                + Text(how).foregroundStyle(WhooshPalette.secondaryLabel))
                .phoneText(WelcomeMetrics.legendText).fixedSize(horizontal: false, vertical: true)
        }
    }
}

/// Step 5's two optional parts, each "off" in words (a state, not a switch: Settings turns them on), and the one promise.
struct WelcomePrivacyOff: View {
    // As drawn (g0.mjs frame 5 `orow`): the sign on its tile, the name, its line under it (never cut), a hairline over each; "off" in words
    // where the drawing has a switch (a switch here would act on nothing: Settings turns them on)
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            WelcomeNeedRow(symbol: "key", what: FirstStartWords.jevKey, line: FirstStartWords.jevHow, value: FirstStartWords.off, quiet: true)
            WelcomeNeedRow(symbol: "iphone", what: FirstStartWords.pushRelay, line: FirstStartWords.pushHow, value: FirstStartWords.off, quiet: true)
            // brand.css:54 `.never{gap:8px;padding-top:10px;box-shadow:inset 0 .5px 0 var(--line);font-size:14px;color:var(--ink)}`,
            // `.never svg{width:17px;color:var(--accent)}`: the regular weight, the shield in the accent, a hairline over it
            HStack(spacing: WelcomeMetrics.neverGap) {
                Image(systemName: "checkmark.shield").font(.system(size: WelcomeMetrics.neverSign)).foregroundStyle(WhooshPalette.accent)
                Text(FirstStartWords.nothingSent).phoneText(WelcomeMetrics.actText).foregroundStyle(WhooshPalette.label)
                    .fixedSize(horizontal: false, vertical: true)
            }
            .padding(.top, WelcomeMetrics.neverTop)
            .frame(maxWidth: .infinity, alignment: .leading)
            .overlay(alignment: .top) { Rectangle().fill(WhooshPalette.separator).frame(height: WelcomeMetrics.keyLine) }
        }
    }
}
