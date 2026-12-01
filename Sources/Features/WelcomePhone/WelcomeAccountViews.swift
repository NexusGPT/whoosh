import SwiftUI

/// Screen 6 of the quick start (g0.mjs frame 6): the add card, then the second way in, "Scan the code from your Mac", in its own card;
/// at the foot Back, "Step 6 of 10" and Skip. Nothing here says a Mac is needed: the phone adds its own mail.
struct WelcomeAccountStep: View {
    let flow: WelcomePhoneFlow
    let m: AppModel
    /// the scroll view's visible height (ruling M2)
    @State private var visible: CGFloat = 0
    /// the fold's end in the scroll's content at rest: none while a field holds the keyboard
    private var fold: CGFloat { flow.runner.editing ? 0 : visible }

    var body: some View {
        ZStack {
            VStack(spacing: 0) {
                ScrollView {
                    // ruling M2: the column lays the card and the scan row out in flow; the first that would cross the visible end starts under it
                    WelcomeFoldStack(end: fold > 0 ? fold - WelcomeMetrics.addColTop : 0, spacing: WhooshSpacing.s12) {   // brand.css `.qcol{left:14px;right:14px;gap:12px}`
                        WelcomeAddCard(model: flow.runner.model, prefix: "iphone-welcome", foldEnd: fold) { _ = flow.submit(m) }
                        WelcomeScanRow { flow.start() }.welcomeFold("scan")
                    }
                    .padding(.horizontal, WelcomeMetrics.addMargin).padding(.top, WelcomeMetrics.addColTop)
                    .frame(maxWidth: WelcomeMetrics.contentMaxWidth)
                    .frame(maxWidth: .infinity)
                }
                .scrollDismissesKeyboard(.interactively)
                .phoneDuoTopBand(WelcomePhoneFeature.surface) { WelcomeStepGround(step: .account) }   // E2.23: the band on the step's own two layers
                // ruling M2 (round 5, one way): the scroll view's OWN height (its container: what it holds never changes it), handed down as a value
                .onGeometryChange(for: CGRect.self, of: { $0.frame(in: .global) }) { r in visible = r.height; WelcomeAddFold.shared.room(end: r.maxY) }
                // when the keyboard takes the room, the content's FOOT stays at the room's foot (the scan card's edge at the keyboard's top), so
                // "Manual setup" stands whole above the keyboard, never cut by its edge (lead r5 QS7)
                .defaultScrollAnchor(.bottom, for: .sizeChanges)
                // while a field holds the keyboard the foot line steps aside: the card's Continue stays whole above the keyboard (round 20)
                if !flow.runner.editing {
                WelcomeAccountFoot(flow: flow)
                .padding(.horizontal, PhoneMetrics.gutter).padding(.vertical, WhooshSpacing.s8)
                .frame(maxWidth: WelcomeMetrics.contentMaxWidth)
                }
            }
        }
    }
}

/// Step 6's foot: Back, the step's place and Skip. ONE name for the place on every step (lead, 23 Nov ruling C): the coach card's own
/// sentence ("Step 6 of 10", "Étape 6 sur 10"), its size and ink (WelcomeStepLine). Between the keys when it fits whole there at that size;
/// else on its own line above the keys, at the right, as on the coach steps. One line, never cut, never scaled down.
struct WelcomeAccountFoot: View {
    let flow: WelcomePhoneFlow
    static var counter: String { WelcomePhoneWords.stepOf(WelcomeStep.account.number) }

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: WhooshSpacing.s8) { back; Spacer(minLength: 0); place; Spacer(minLength: 0); skip }
            VStack(alignment: .trailing, spacing: WhooshSpacing.s8) {
                place
                HStack(spacing: WhooshSpacing.s8) { back; Spacer(minLength: 0); skip }
            }
        }
    }

    private var back: some View { WelcomeKey(control: WelcomeControls.back, kind: .plain) { _ = flow.back() } }
    private var skip: some View { WelcomeKey(control: WelcomeControls.skip, kind: .quiet) { _ = flow.skip() } }
    private var place: some View {
        Text(Self.counter).phoneText(WelcomeMetrics.kickText).foregroundStyle(WhooshPalette.tertiaryLabel)   // `.fsd{font-size:13px;color:var(--glyph3)}`
            .lineLimit(1).fixedSize(horizontal: true, vertical: false)
            .whooshAx("iphone-welcome.step-of")   // measurable: the check reads that it is drawn whole (device run bed0025be: no box with a plain id)
    }
}

/// The second way in (g0.mjs frame 6, the row under the card): a camera sign, "Scan the code from your Mac", its line, a chevron.
struct WelcomeScanRow: View {
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            // brand.css `.gr{gap:12px;padding:10px 12px 10px 14px}`, `.gi{width:29px;height:29px;border-radius:8px;color:var(--ink2);background:var(--chip)}`,
            // `.gi svg` 19, the title 16.5, `.gt small` 13
            HStack(spacing: WelcomeMetrics.rowIconGap) {
                Image(systemName: "camera").font(.system(size: WelcomeMetrics.scanSign)).foregroundStyle(WhooshPalette.secondaryLabel)
                    .frame(width: WelcomeMetrics.scanTile, height: WelcomeMetrics.scanTile)
                    .background(RoundedRectangle(cornerRadius: WelcomeMetrics.rowTileRadius, style: .continuous).fill(WhooshPalette.fill))
                VStack(alignment: .leading, spacing: WhooshSpacing.s2) {
                    Text(WelcomePhoneWords.scanRow).phoneText(WelcomeMetrics.scanTitle).foregroundStyle(WhooshPalette.label)
                    Text(WelcomePhoneWords.scanRowLine).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
                        .fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: 0)
                if WelcomeTransfer.offered {
                    Image(systemName: "chevron.right").foregroundStyle(WhooshPalette.tertiaryLabel)
                } else {
                    // the app's one drawn "Coming soon" mark (the AI settings' chip, SettingsAIPhoneEngine.swift:61) and its catalogue word
                    SAIChip(text: SettingsAIPhoneWords.comingSoon).accessibilityIdentifier("iphone-welcome.scan.coming-soon")
                }
            }
            .padding(.leading, WhooshSpacing.s14).padding(.trailing, WhooshSpacing.s12).padding(.vertical, WhooshSpacing.s10)
            .padding(WhooshSpacing.s6)   // the row's card `.addc` with `padding:6px 6px`
            .background(WelcomeCardGround())
            .contentShape(Rectangle())
        }
        .buttonStyle(PressStyle())
        // measurable (r8 R8.1): the check reads the plain ground between this card's foot and the foot keys (step-6-ground-plain)
        .whooshAx(WelcomeControls.scan.ax)
    }
}

/// The add-account screen the other parts open (`PhoneRouter.shared.openPart("iphone-add-account")`): the same card, the same path.
/// An added account takes the person back to the screen that opened it, with the account listed; the frame's way-out key cancels.
struct WelcomeAddScreen: View {
    private let runner = WelcomeAddRunner.shared

    var body: some View {
        ZStack {
            PhoneGround.list.ignoresSafeArea()
            ScrollView {
                WelcomeAddCard(model: runner.model, prefix: WelcomeAddScreenDoor.surface) { _ = WelcomeAddScreenDoor.submit() }
                    .padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s16)
                    .frame(maxWidth: WelcomeMetrics.contentMaxWidth)
                    .frame(maxWidth: .infinity)
            }
            .scrollDismissesKeyboard(.interactively)
            .phoneDuoTopBand(WelcomeAddScreenDoor.surface, ground: PhoneGround.list)   // E2.19: the top band while scrolled (PhoneDuoTopBand)
        }
        .onAppear { AppModel.shared.surface = WelcomeAddScreenDoor.surface; WelcomeAddScreenDoor.appeared() }
    }
}
