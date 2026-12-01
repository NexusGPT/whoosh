import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

/// One offer chip (drawn `.sug span`: 13.5 words, the `--sugbg` ground (the Mac's `background`), a 1-point line in `--line` (separator), radius 16,
/// padding 7 12). 13.5 takes the scale's footnote (13). The drawn soft shadow (0 2 8, 5 % black) is not drawn: no token holds it.
struct PhoneFootOfferChip: View {
    let offer: PhoneFootOffer

    var body: some View {
        Button(action: offer.action) {
            Text(offer.words).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.label).lineLimit(1).fixedSize()
                .padding(.vertical, PhoneMetrics.offerChipPadV).padding(.horizontal, PhoneMetrics.offerChipPadH)
                .background(WhooshPalette.background, in: RoundedRectangle(cornerRadius: PhoneMetrics.offerChipRadius, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: PhoneMetrics.offerChipRadius, style: .continuous).strokeBorder(WhooshPalette.separator, lineWidth: 1))
        }
        .buttonStyle(PressStyle())
        .whooshAx(offer.id)
    }
}

/// A pill of the field, drawn from the screen's data (PhoneFootPill).
struct PhoneFootPillView: View {
    let pill: PhoneFootPill

    var body: some View {
        HStack(spacing: WhooshSpacing.s2) {
            Text(pill.words).phoneText(PhoneType.footnote, emphasized: true).lineLimit(1).fixedSize()
            // THE CROSS'S TOUCH IS A KEY'S (the closed Duo's walk s12, 23 Nov: a 13 by 60 target missed): keyTarget square, the drawn 12 sign at
            // its trailing end where the board draws it; the room it takes reaches LEFT over the token's own words only (never the typed text
            // after the token), so the layout keeps the drawn sizes
            Button { PhoneFindTaps.cross &+= 1; pill.remove() } label: {
                Image(systemName: "xmark").font(.system(size: PhoneMetrics.pillCross, weight: .semibold))
                    .frame(minWidth: PhoneMetrics.keyTarget, minHeight: PhoneMetrics.keyTarget, alignment: .trailing).contentShape(Rectangle())
            }
            .buttonStyle(PressStyle()).accessibilityLabel(Words.text("Remove")).whooshAx(pill.id + ".remove")
            .padding(.leading, PhoneMetrics.pillCross - PhoneMetrics.keyTarget)
        }
        .foregroundStyle(WhooshPalette.accent)
        .padding(.leading, WhooshSpacing.s12).padding(.trailing, WhooshSpacing.s8)
        .frame(height: PhoneMetrics.pillHeight)
        .background(WhooshPalette.mine, in: Capsule())
        .accessibilityElement(children: .contain)
        .whooshAx(pill.id)
    }
}

/// Where the field's taps land (the lead, s14: a tap on the token's cross did nothing on the closed Duo): the cross's own act and the field's
/// capsule (a tap that missed every control in it), counted since launch, served `pill_cross_taps` and `field_taps`; a tap that reached
/// neither never arrived at the field. Plain counts, written only by the acts that run anyway.
@MainActor enum PhoneFindTaps {
    static var cross = 0
    static var field = 0
    /// N2.4 (unit N2 round 2, s196): every touch that lands inside the typing field's served box, its text included, counted by the window's
    /// watch (PhoneFieldTouch) before the text field takes it; served `field_touches`.
    static var touch = 0
}

/// N2.4: the touches the text field takes for itself (a finger on its text never reaches the capsule's tap gesture). ONE recognizer on the
/// key window, asked for every touch at its start (`shouldReceive`); it counts a touch inside the field's box and answers false, so it never
/// tracks a touch, never recognizes, never cancels or delays one: the text field and every other recognizer get each touch whole.
@MainActor enum PhoneFieldTouch {
    /// Installs the watch on the key window once (a later window, the scene's again, gets its own); a call with it installed does nothing.
    static func install() {
        #if canImport(UIKit)
        PhoneFieldTouchWatch.shared.install()
        #endif
    }
}

#if canImport(UIKit)
@MainActor final class PhoneFieldTouchWatch: NSObject, UIGestureRecognizerDelegate {
    static let shared = PhoneFieldTouchWatch()
    private weak var window: UIWindow?

    func install() {
        let anchored = PhoneWindowAnchor.window   // SC2i: the window the phone's root lays out in (WindowControl.swift); its move installs this
        guard let w = anchored, w !== window else { return }
        let g = UITapGestureRecognizer()
        g.cancelsTouchesInView = false
        g.delaysTouchesBegan = false
        g.delaysTouchesEnded = false
        g.delegate = self
        w.addGestureRecognizer(g)
        window = w
    }

    func gestureRecognizer(_ g: UIGestureRecognizer, shouldReceive touch: UITouch) -> Bool {
        if PhoneFrameState.shared.findField.contains(touch.location(in: nil)) { PhoneFindTaps.touch &+= 1 }
        return false
    }
}
#endif

/// WHICH field holds the keyboard, whatever screen is on top (24 Nov, the opened Duo's o3: with a mail on the right the top is the mail while
/// the list pane's search field holds the focus, so `find_focus`, judged against the top, stays false). The focus record's own surface when
/// its focus is true, else "": served `find_focus_of`, read from the record PhoneFootFindField already writes (nothing new runs per frame).
@MainActor enum PhoneFindFocus {
    static var fields: ControlRow {
        guard let f = PhoneFrameState.shared.findFocus, f.focus else { return ["find_focus_of": ""] }
        return ["find_focus_of": f.surface]
    }
}

/// The pill's drawn sizes (index.html:58 `.pill`: 14 words + 8 + 8 padding = 34 tall; `.pill svg` 12), beside the frame's metrics.
extension PhoneMetrics {
    static let pillHeight: CGFloat = 34
    static let pillCross: CGFloat = 12
    /// The pills' share of the field's inner width at most; the typed words keep the rest (lead's ruling, 20 Nov).
    static let pillShareMax: CGFloat = 2.0 / 3.0
    /// The raised field (index.html:57 `.fld.up`: left 10, right 10, height 56, radius 28 = a capsule, padding 0 16 0 8).
    static let raisedHeight: CGFloat = 56
    static let raisedSide: CGFloat = sideAir     // E2.1 (28 Nov): 16 from each side of the screen, was the drawn 10
    static let raisedLead: CGFloat = 8
    static let raisedTrail: CGFloat = 16
    /// The offers' line (index.html `.sug`: top 418, height 56, padding 12 12 0, gap 8, background clear to --ground at 45 %; `.fld.up` top 478, so
    /// 4 between; `.sug span` radius 16, padding 7 12).
    static let offerLine: CGFloat = 56
    static let offerGap: CGFloat = 4
    static let offerTop: CGFloat = 12
    static let offerSide: CGFloat = sideAir      // E2.1 (28 Nov): the chips 16 from the screen's side on every form, was the drawn 12
    static let offerChipGap: CGFloat = 8
    static let offerChipRadius: CGFloat = 16
    static let offerChipPadV: CGFloat = 7
    static let offerChipPadH: CGFloat = 12
}
