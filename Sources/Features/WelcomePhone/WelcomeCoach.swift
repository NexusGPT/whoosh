import SwiftUI

/// The coach steps (2 to 5, 7, 8, 8a): the stage above, the coach card below, ONE of each for all of them (WelcomeCoachContent), so a step
/// change never rebuilds them (lead's motion design, 20 Nov: the whole step was taken away and the next faded in over the inbox). The stage
/// and the card's words change by a fade THROUGH (the old out over the first third, then the new in: the stage 12 pt from the direction of
/// travel, the words rising 8 pt); the card stays in place, its height eases on one value, its foot fixed; the dots move to the next dot; all in
/// MOTION_MAX_MS, ease-out. The card is opaque and no text sits on a pattern (owner, 18 Nov 2026).
struct WelcomeCoachScreen: View {
    /// step 2's field holds the keyboard
    static func typing(_ flow: WelcomePhoneFlow) -> Bool { flow.step == .search && flow.tryFocused }

    let flow: WelcomePhoneFlow
    let m: AppModel
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        ZStack {
            VStack(spacing: WhooshSpacing.s16) {
                WelcomeSceneFit(fill: flow.step == .notify, absentAllowed: flow.step == .privacy, onTight: { if $0 { smallBody = true } }) {   // whole or absent, never cut by the screen's edge (WelcomeSceneFit.swift)
                    ZStack(alignment: .top) {
                        WelcomeCoachContent.stage(flow.step, flow)
                            .environment(\.welcomeSceneOwner, flow.step.number)   // the stage's parts are this step's (round 5)
                            .id(flow.step)
                            .transition(WelcomeCoachContent.stageMove(back: flow.movedBack, reduce: reduceMotion))
                    }
                }
                // ruling Q7 (lead, 24 Nov): step 8's draft is never drawn under the least scale: with the card's body on its smallest step it leaves whole
                .environment(\.welcomeSceneLeavesAfterBody, flow.step == .replies)
                .environment(\.welcomeSceneBodySmall, smallBody)
                .environment(\.welcomeSceneStep, flow.step.number)   // the fit counts only this step's parts
                .frame(maxWidth: WelcomeMetrics.contentMaxWidth, maxHeight: .infinity, alignment: .top).padding(.horizontal, PhoneMetrics.gutter)
                .padding(.top, WhooshSpacing.s16).clipped()   // never under the status bar, never past its own room (round 20)
                .accessibilityElement(children: .contain).whooshAx("iphone-welcome.stage")
                .zIndex(1)   // the sample lines stand above the card's dotted ground (brand.css `.qs .stage{z-index:2}`, `.cwrap .au{z-index:1}`)
                // While step 2's field holds the keyboard the card steps aside, so no key shows through the keyboard; Search on the keyboard brings it back.
                if !Self.typing(flow) {
                    WelcomeCoachCard(flow: flow, m: m, smallBody: smallBody)
                        .onGeometryChange(for: CGFloat.self, of: { $0.frame(in: .global).minY }) { y in WelcomeSceneLog.cardTop = y }   // served: the scene's clear above it
                        .background(alignment: .topLeading) { WelcomeCoachGlow() }   // the dotted ground rises from behind the card
                        .accessibilityElement(children: .contain).whooshAx("iphone-welcome.card")
                        .padding(.horizontal, WelcomeMetrics.coachMargin).padding(.bottom, WelcomeMetrics.coachFoot)   // `.qs .coach{margin:0 10px}`; down to the screen's foot
                        .frame(maxWidth: WelcomeMetrics.contentMaxWidth)
                }
            }
            .frame(maxWidth: .infinity)
            .ignoresSafeArea(.container, edges: .bottom)   // the card reaches the screen's foot, as drawn (the keyboard's room is kept: .container only)
            // ...but only for step 2's OWN field: a keyboard the quick start did not raise (a field of the screen under the veil holding the focus)
            // never lifts the card (run local15, build c102811fb: step 2's card 172 high, its foot 198 above the screen's, the other steps 26)
            .ignoresSafeArea(.keyboard, edges: Self.typing(flow) ? Edge.Set() : .bottom)
        }
        .animation(WelcomeCoachContent.motion(reduceMotion), value: flow.step)
        .onChange(of: flow.step) { _, _ in smallBody = false }   // each step starts at the drawn body size
    }

    /// Rule 3 (the lead, 23 Nov): the step's lesson cannot fit whole at the least scale: the card's body takes the design's smallest step. Set
    /// once for the step (never back and forth while the card's height changes), reset at the next step.
    @State private var smallBody = false
}

/// The coach card: a kicker with its sign, the title, the line, what the step adds, then the ten dots, "Step n of 10" and the keys. The card
/// and its foot stay; the words above the dots change with the step (WelcomeCoachContent.wordsMove).
struct WelcomeCoachCard: View {
    let flow: WelcomePhoneFlow
    let m: AppModel
    var smallBody = false
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    /// The words' box height: ONE animated value (MOTION_MAX_MS, ease-out), so the card grows or shrinks with the words over the step change,
    /// its foot fixed (lead, 20 Nov: the new box was taken at once, its top edge cut 28 pt in the first frame while the words still faded).
    @State private var wordsHeight: CGFloat = 0

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            ZStack(alignment: .topLeading) {
                words(WelcomeCoachContent.words(flow.step))
                    .fixedSize(horizontal: false, vertical: true)
                    .onGeometryChange(for: CGFloat.self, of: { $0.size.height }) { h in settle(h) }
                    .id(flow.step)
                    .transition(WelcomeCoachContent.wordsMove(reduce: reduceMotion))
            }
            .frame(height: wordsHeight > 0 ? wordsHeight : nil, alignment: .top)
            .mask(alignment: .top) {   // clipped at the foot only, so neither the old nor the new words cross the dots while the box moves
                Rectangle().padding(.horizontal, -WelcomeMetrics.wordsBleed).padding(.top, -WelcomeMetrics.wordsBleed)
            }
            WelcomeStepLine(n: flow.step.number).padding(.top, WelcomeMetrics.coachDotsTop)   // `.fsd{margin:14px 0 12px}`
            WelcomeFootKeys(flow: flow, m: m).padding(.top, WelcomeMetrics.coachKeysTop)
        }
        .padding(.top, WelcomeMetrics.coachPadTop).padding(.horizontal, WelcomeMetrics.coachPadSide).padding(.bottom, WelcomeMetrics.coachPadBottom)   // `.coach` padding 18 18 16
        .background(WelcomeCardGround())
    }

    /// The current step's words report their height; the box follows on the step change's own curve (none at first sight, none under Reduce Motion).
    private func settle(_ h: CGFloat) {
        guard h > 0, h != wordsHeight else { return }
        if wordsHeight == 0 || reduceMotion { wordsHeight = h; return }
        // each ease counted until its end (the animation's own completion, no timer): served as `card_moving` so a reader of the scene's room
        // waits for the card to stand (round 3, build 831090e10: step 4's card read at 341.9 on its way from 410.0 to 324.0)
        WelcomeSceneLog.cardMoves += 1
        withAnimation(WelcomeCoachContent.motion(reduceMotion)) { wordsHeight = h } completion: {   // completion: when logically complete
            MainActor.assumeIsolated { WelcomeSceneLog.cardMoves = max(0, WelcomeSceneLog.cardMoves - 1) }
        }
    }

    /// The paragraph in the second ink; a step's bold end (step 2's "Try it: type a word.") in the same flow, the first ink, semibold: ONE Text
    /// of two runs (brand.css:33 `.coach p b{color:var(--ink);font-weight:600}`, g0.mjs frame 2 `<b>Try it: type a word.</b>` inside the `<p>`).
    static func line(_ w: WelcomeCoachContent.Words) -> Text {
        guard let bold = w.bold else { return Text(w.line).foregroundStyle(WhooshPalette.secondaryLabel) }
        return Text(w.line + " ").foregroundStyle(WhooshPalette.secondaryLabel) + Text(bold).fontWeight(.semibold).foregroundStyle(WhooshPalette.label)
    }

    private func words(_ w: WelcomeCoachContent.Words) -> some View {
        // the drawn spaces (brand.css `.coach h5{margin:6px 0 6px}`, `.cx{margin-top:12px}`): 6 under the kicker, 6 under the title, 12 above what the step adds
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: WhooshSpacing.s6) {
                if let symbol = w.symbol { Image(systemName: symbol).font(.system(size: WelcomeMetrics.kickSign, weight: .semibold)) }
                Text(w.kicker).phoneText(WelcomeMetrics.kickText, emphasized: true)
            }
            .frame(height: WelcomeMetrics.kickText.lineHeight)   // framed at its line: never taller than the token (lead r12)
            .foregroundStyle(WhooshPalette.secondaryLabel)   // brand.css `.kick{font-size:13px;font-weight:600;color:var(--ink2)}`
            .whooshAx("iphone-welcome.kicker")   // measurable (lead r9)
            Text(w.title).phoneText(WelcomeMetrics.coachTitle).foregroundStyle(WhooshPalette.label).accessibilityAddTraits(.isHeader)
                .fixedSize(horizontal: false, vertical: true).whooshAx("iphone-welcome.title")
                .padding(.top, WelcomeMetrics.coachHeadGap)
            Self.line(w).phoneText(smallBody ? WhooshTypography.caption : WelcomeMetrics.coachBody)   // rule 3: the smallest step (11)
                .fixedSize(horizontal: false, vertical: true).accessibilityIdentifier("iphone-welcome.line")
                .padding(.top, WelcomeMetrics.coachHeadGap)
            if WelcomeCoachContent.hasExtra(flow.step) {
                WelcomeCoachContent.extra(flow.step, flow, m).padding(.top, WelcomeMetrics.coachExtraTop)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

/// The opaque card ground (brand.css `.coach`, `.addc`: radius 22, `box-shadow:0 12px 24px rgba(0,0,0,.14),0 0 0 .5px rgba(0,0,0,.06)`): the
/// window's own colour (no glass: nothing shows through), a 0.5 hairline and the soft lift shadow.
struct WelcomeCardGround: View {
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: WelcomeMetrics.coachRadius, style: .continuous)
        shape.fill(WhooshPalette.background)
            .overlay(shape.strokeBorder(WhooshPalette.separator, lineWidth: WelcomeMetrics.keyLine))
            .shadow(color: WhooshGlass.thumbShadow.color(scheme), radius: WelcomeMetrics.coachShadow, y: WelcomeMetrics.coachShadow)
    }
}

/// The ten dots and "Step n of 10" at the line's right end (brand.css `.fsd{display:flex;justify-content:space-between}`).
struct WelcomeStepLine: View {
    let n: Int

    var body: some View {
        HStack(spacing: WhooshSpacing.s8) {
            WelcomeDots(n: n)
            Spacer(minLength: WhooshSpacing.s8)
            Text(WelcomePhoneWords.stepOf(n)).phoneText(WelcomeMetrics.kickText).foregroundStyle(WhooshPalette.tertiaryLabel)   // `.fsd{font-size:13px;color:var(--glyph3)}`
                .accessibilityIdentifier("iphone-welcome.step-of")
        }
        .frame(height: WelcomeMetrics.kickText.lineHeight)   // framed at its line (lead r12)
    }
}

/// The ten dots (brand.css `.fsdots{gap:6px}`, `.fsdots i{width:6px;height:6px;border-radius:50%;background:var(--glyph3);opacity:.55}`,
/// `.fsdots i.on{background:var(--accent);opacity:1}`). The coach steps draw the current one as a round dot (g0.mjs `foot` calls `fsdots(n)`);
/// only step 1 draws it as a pill of 14 (`fsdots(1, true)`, `.fsdots.pill i.on{width:14px}`).
struct WelcomeDots: View {
    let n: Int
    var pill = false
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        HStack(spacing: WelcomeMetrics.stepDotGap) {
            ForEach(1...FirstStartModel.stepCount, id: \.self) { i in
                Capsule().fill(i == n ? AnyShapeStyle(WhooshPalette.accent) : AnyShapeStyle(WhooshPalette.tertiaryLabel.opacity(WelcomeMetrics.dotOffOpacity)))
                    .frame(width: i == n && pill ? WelcomeMetrics.dotOn : WelcomeMetrics.dot, height: WelcomeMetrics.dot)
            }
        }
        .animation(reduceMotion ? nil : .easeOut(duration: Double(WhooshConstants.MOTION_MAX_MS) / 1000), value: n)
        .accessibilityHidden(true)
    }
}

/// The keys of a coach step, as drawn (g0.mjs `.fsb`): Back, Skip, then the step's go word filled. Each carries its act's id.
struct WelcomeFootKeys: View {
    let flow: WelcomePhoneFlow
    let m: AppModel

    var body: some View {
        // one line as drawn; when the width cannot hold every key WHOLE (a long go word: "Autoriser les notifications" on the closed Duo), the go
        // key stands on its own line under Back and Skip, at the right: no key is ever cut nor pushed past the card (lead, 23 Nov)
        ViewThatFits(in: .horizontal) {
            HStack(spacing: WhooshSpacing.s8) { leading; Spacer(minLength: 0); quiet; go }
            VStack(alignment: .trailing, spacing: WhooshSpacing.s8) {
                HStack(spacing: WhooshSpacing.s8) { leading; Spacer(minLength: 0); quiet }
                go
            }
            .environment(\.welcomeWideGo, true)   // the main key alone on its line takes the card's full width (lead, 24 Nov Q6)
        }
    }

    private var c: [WelcomeControl] { flow.controls }
    @ViewBuilder private var leading: some View {
        if c.contains(WelcomeControls.back) { WelcomeKey(control: WelcomeControls.back, kind: .plain) { _ = flow.back() } }
    }
    @ViewBuilder private var quiet: some View {
        if c.contains(WelcomeControls.skip) { WelcomeKey(control: WelcomeControls.skip, kind: .quiet) { _ = flow.skip() } }
        if c.contains(WelcomeControls.notNow) { WelcomeKey(control: WelcomeControls.notNow, kind: .quiet) { flow.answerNotify(allow: false, m) } }
    }
    @ViewBuilder private var go: some View {
        if c.contains(WelcomeControls.next) { WelcomeKey(control: WelcomeControls.next, kind: .filled) { _ = flow.next(m) } }
        if c.contains(WelcomeControls.allow) { WelcomeKey(control: WelcomeControls.allow, kind: .filled) { flow.answerNotify(allow: true, m) } }
    }
}

private struct WelcomeWideGoKey: EnvironmentKey { static let defaultValue = false }

extension EnvironmentValues {
    /// the foot's main key stands alone on the lower line: it takes the full width
    var welcomeWideGo: Bool {
        get { self[WelcomeWideGoKey.self] }
        set { self[WelcomeWideGoKey.self] = newValue }
    }
}

/// One key of the foot, as drawn (brand.css `.fsb span{height:44px;border-radius:12px;padding:0 16px;font-size:16px;background:var(--chip);
/// box-shadow:inset 0 0 0 .5px var(--line);color:var(--ink)}`, `.fsb .p{background:var(--accent);color:#fff}`): a rounded rectangle. Back and
/// Skip (`quiet`) are the same live key in the first ink; `filled` is the step's one main act.
struct WelcomeKey: View {
    enum Kind { case filled, plain, quiet }
    let control: WelcomeControl
    let kind: Kind
    let action: () -> Void
    @Environment(\.welcomeWideGo) private var wideGo

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: WelcomeMetrics.keyRadius, style: .continuous)
        Button(action: action) {
            // a key's word is never broken or cut, in any language, at any width: one line, the key takes the word's own width
            // (brand.css `.fsb span{white-space:nowrap}`); the line of keys gives way elsewhere
            Text(Words.text(control.label)).phoneText(PhoneType.callout).lineLimit(1).fixedSize(horizontal: true, vertical: false)
                .foregroundStyle(kind == .filled ? AnyShapeStyle(WhooshPalette.onAccent) : AnyShapeStyle(WhooshPalette.label))
                .padding(.horizontal, WhooshSpacing.s16).frame(maxWidth: kind == .filled && wideGo ? .infinity : nil, minHeight: WelcomeMetrics.textButton)
                .background(shape.fill(kind == .filled ? AnyShapeStyle(WhooshPalette.accent) : AnyShapeStyle(WhooshPalette.fill)))
                .overlay { if kind != .filled { shape.strokeBorder(WhooshPalette.separator, lineWidth: WelcomeMetrics.keyLine) } }
                .contentShape(shape)
        }
        .buttonStyle(PressStyle())
        .whooshAx(control.ax)   // measurable: the check reads each key's box
    }
}
