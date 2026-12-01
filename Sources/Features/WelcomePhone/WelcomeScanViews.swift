import SwiftUI

/// Screen 6a: the Mac's code. The screen says what the camera is for BEFORE the system asks (docs/PRD.md:38): the words are up from the
/// tap, the question follows (WelcomePhoneFlow.start). A test copy shows the frame with no camera and never asks. The screen is the camera's
/// own dark one (g0.mjs frame 6a `darkapp`): the whole step draws in the app's dark tokens, whatever the phone's appearance, as a camera does.
struct WelcomeScanStep: View {
    let flow: WelcomePhoneFlow
    let m: AppModel

    var body: some View {
        WelcomeStepFrame(title: WelcomePhoneWords.scanRow, line: WelcomePhoneWords.scanLine, camera: true,
                         art: { viewfinder },
                         foot: {
            // g0.mjs:60 `.camt` at 540: the hold line, then the note (`margin-top:14px;font-size:13.5px`); `.under fsb`: two keys, left and right
            VStack(spacing: WelcomeMetrics.camNoteGap) {
                Text(WelcomePhoneWords.scanHold).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
                    .multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true).accessibilityIdentifier("iphone-welcome.hold")
                Text(WelcomePhoneWords.scanNote).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
                    .multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true).accessibilityIdentifier("iphone-welcome.scan-note")
            }
            .padding(.horizontal, WelcomeMetrics.camNoteInset)
            Spacer(minLength: WhooshSpacing.s16)
            HStack(spacing: WhooshSpacing.s8) {
                WelcomeKey(control: WelcomeControls.cancel, kind: .plain) { _ = flow.back() }
                Spacer(minLength: 0)
                WelcomeKey(control: WelcomeControls.noMac, kind: .quiet) { flow.noMacYet() }
            }
        })
        .environment(\.colorScheme, .dark)
    }

    private var viewfinder: some View {
        let shape = RoundedRectangle(cornerRadius: WelcomeMetrics.frameRadius, style: .continuous)
        return ZStack {
            shape.fill(PhoneGround.trackFill)
            camera
            WelcomeBrackets()
                .stroke(WhooshPalette.label, style: StrokeStyle(lineWidth: WelcomeMetrics.frameStroke, lineCap: .round, lineJoin: .round))
        }
        .frame(width: WelcomeMetrics.frameSide, height: WelcomeMetrics.frameSide)
        .clipShape(shape)
    }

    /// The live scanner only once the camera was granted after the tap; until then (and in a test copy) the frame's sign.
    @ViewBuilder private var camera: some View {
        #if os(iOS) && canImport(VisionKit)
        if !WelcomeTestCopy.on, flow.cameraAnswer == "granted", WelcomeScanner.canScan {
            WelcomeScannerView(onCode: { flow.scanned($0, m) }, onFail: { flow.refuse(.noCamera) })
        } else {
            sign
        }
        #else
        sign
        #endif
    }

    private var sign: some View {
        Image(systemName: "qrcode.viewfinder").font(.system(size: WelcomeMetrics.frameSide / 3, weight: .light))
            .foregroundStyle(WhooshPalette.tertiaryLabel)
    }
}

/// The accounts arriving from the Mac: each with its real mark, name and colour, in the Mac's order, with a count. Continue never waits.
struct WelcomeArrivingStep: View {
    let flow: WelcomePhoneFlow
    let m: AppModel
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        let line = flow.complete
            ? Words.text("%lld accounts, no password asked", flow.total)
            : Words.text("%lld of %lld accounts", flow.arrived.count, flow.total)
        WelcomeStepFrame(title: WelcomePhoneWords.yourAccounts, line: line, middle: AnyView(list),
                         art: { WelcomeMark(size: WelcomeMetrics.markSmall) },
                         foot: { WelcomeMainButton(control: WelcomeControls.next) { _ = flow.next(m) } })
    }

    private var list: some View {
        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(spacing: 0) {
                    ForEach(Array(flow.arrived.enumerated()), id: \.element.id) { i, a in
                        WelcomeAccountRow(account: a, index: i)
                            .transition(reduceMotion ? .opacity : .opacity.combined(with: .offset(y: WelcomeMetrics.arrivalRise)))
                    }
                }
                .animation(reduceMotion ? nil : WhooshMotion.newRow, value: flow.arrived.count)
            }
            .scrollIndicators(.hidden)
            .onChange(of: flow.arrived.count) { _, _ in
                if let last = flow.arrived.last { proxy.scrollTo(last.id, anchor: .bottom) }
            }
        }
        .accessibilityIdentifier("iphone-welcome.accounts")
    }
}

/// One arrived account: its mark (the shared account mark at the list size), its name and its address; a hairline under it.
struct WelcomeAccountRow: View {
    let account: PhoneAccount
    let index: Int

    var body: some View {
        HStack(spacing: WhooshSpacing.s12) {
            PhoneAccountMark(account: account)
            VStack(alignment: .leading, spacing: 0) {
                Text(account.name).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.label).lineLimit(1)
                Text(account.address).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
            }
            Spacer(minLength: 0)
        }
        .padding(.horizontal, PhoneMetrics.gutter).padding(.vertical, WhooshSpacing.s8)
        .frame(height: PhoneMetrics.accountRow)
        .overlay(alignment: .bottom) {
            Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator / 2)
                .padding(.leading, PhoneMetrics.gutter + PhoneMetrics.tileSmall + WhooshSpacing.s12)
        }
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("iphone-welcome.accounts.\(index)")
    }
}
