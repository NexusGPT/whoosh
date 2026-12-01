import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

/// THE SIGN RULE, one for every sign the frame draws as a system symbol (lead, 21 Nov, the pictures of build 8359395b7 beside drawings 1 and 2:
/// the foot keys' tray, pencil and check, the field's microphone and spark, drawn heavier and larger than the board; the check about 19 points
/// wide for 15 drawn, its line near 3 for 2). The board draws every sign in a 24 box (k.mjs `p`) stroked 1.7 (`.ph svg{stroke-width:1.7}`), most
/// keeping 4 of the 24 empty on each side, so a sign's INK is its box's 16 / 24; a system symbol is sized to that ink (its font size is about
/// its ink) at the weight of a 1.7 / 24 line, the medium the group tiles' signs take (PhoneGroupSign: the same 1.7 / 24 line). The box is the
/// place's: a foot key `.bb svg` 25, a Duo column key `.k>i svg` 23, the field's signs `.fi svg` 22 (PHONE_FIELD_MIC_PT).
enum PhoneSign {
    static let footBox: CGFloat = 25     // kit `.bb svg{width:25px;height:25px}`
    static let columnBox: CGFloat = 23   // duo.css `.k>i svg{width:23px;height:23px}`, a cap's cells too
    static var fieldBox: CGFloat { PhoneMetrics.fieldMic }   // `.fi svg{width:22px;height:22px}`
    static let weight: Font.Weight = .medium

    /// The ink of a sign drawn in `box`: 16 of its 24.
    static func ink(_ box: CGFloat) -> CGFloat { box * (PhoneMetrics.signViewBox - 2 * PhoneMetrics.signMargin) / PhoneMetrics.signViewBox }

    /// THE FIT (lead, 21 Nov, build 2da45e552: the inbox's tray 23.7 wide in the foot's 25 box, drawn 20): a wide symbol at the ink's font size
    /// is wider than the board ever draws a sign, so no sign's side passes `room` of its box (the board's widest drawn ink, 2 of the 24 kept on
    /// each side, the check's SIGN_ROOM 0.85 with a margin): the font size shrinks by what the symbol's own box passes it. Measured once per name and box.
    /// 0.82, not 0.84 (the lead, local36: the tray drawn 21.3 for a room of 21.2): the tray shrunk to 0.84 of its box was drawn about
    /// 1.4 % wider than its image measured, so the margin takes that difference too.
    static let room: CGFloat = 0.82
    @MainActor static func size(_ name: String, _ box: CGFloat) -> CGFloat {
        let ink = ink(box)
        #if canImport(UIKit)
        let key = "\(name)@\(box)"
        if let s = fitted[key] { return s }
        let image = UIImage(systemName: name, withConfiguration: UIImage.SymbolConfiguration(pointSize: ink, weight: .medium))
        let side = image.map { max($0.size.width, $0.size.height) } ?? 0
        let s = side > box * room ? ink * box * room / side : ink
        fitted[key] = s
        return s
        #else
        return ink
        #endif
    }
    @MainActor private static var fitted: [String: CGFloat] = [:]
}

extension Image {
    /// A system symbol drawn as the board draws a sign in `box` (PhoneSign), `name` its own name (the fit reads its box).
    @MainActor func phoneSign(_ box: CGFloat, fit name: String) -> some View { font(.system(size: PhoneSign.size(name, box), weight: PhoneSign.weight)) }
}

extension View {
    /// The drawn sign's own box for the state row (`sign_frames`, `field_sign_frames`): the driven case reads it against the rule.
    /// PER DRAWING (the lead, dev-ed28b5cac on the real opened Duo: the list pane's field sign served none while drawn: a leaving twin of the same
    /// id wiped it): each drawing reports under its own instance, and its leaving takes only its own box away.
    func phoneSignBox(_ id: String) -> some View {
        modifier(PhoneSignBoxReporter(id: id))
    }

    /// UNIT K1: a KEY's sign gives its drawn bounds to its key's own reader (PhoneKeyBox), which carries them on the key's one report: the
    /// sign's box is measured, never computed, and makes no report of its own. The field's signs (in no key) keep `phoneSignBox`.
    func phoneKeySignPlace() -> some View { anchorPreference(key: PhoneKeySignAnchor.self, value: .bounds) { $0 } }
}

/// The drawn bounds of a key's sign, read by the key's own box reader (the first sign of the key's content).
struct PhoneKeySignAnchor: PreferenceKey {
    static var defaultValue: Anchor<CGRect>? { nil }
    static func reduce(value: inout Anchor<CGRect>?, nextValue: () -> Anchor<CGRect>?) { value = value ?? nextValue() }
}

/// UNIT K1, the field's signs: the door hears a drawing at its first box and at its rest only (PhoneKeyBox's rule); every box between goes to the
/// plain store (PhoneKeyLive), and ONE rest task per movement makes the reader anew once the boxes stop (change A).
private struct PhoneSignBoxReporter: ViewModifier {
    let id: String
    @State private var instance = PhoneFrameState.keyInstance()   // this drawing's own box, never another's of the same id
    @State private var rested = 0   // the reader made anew once a movement has ended: its first box is the rest report
    @State private var moving = false

    func body(content: Content) -> some View {
        let live = id + ".sign"   // the sign's own entry in the plain store, never its key's
        return content
            .background {
                Color.clear
                    .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { b in
                        PhoneKeyLive.kept(live, b, instance: instance)
                        let said = PhoneKeyLive.tell("\(rested)", id: live, instance: instance, box: b, sign: nil)
                        if said.door { PhoneFrameState.shared.setSignFrame(id, b, instance: instance) }
                        if !said.fresh || rested == 0, !moving { moving = true }   // the arrival, or a box after the first: its one rest task
                    }
                    .id(rested)
                    .allowsHitTesting(false).accessibilityHidden(true)
            }
            .onDisappear { PhoneFrameState.shared.setSignFrame(id, nil, instance: instance) }
            .onDisappear { PhoneKeyLive.gone(live, instance: instance) }
            .task(id: moving) {
                guard moving else { return }; PhoneKeyTrace.movingWrites &+= 1   // RD1a: one per `moving` write (the task starts once per write)
                repeat { try? await Task.sleep(for: .seconds(PhoneFrameMotion.pushSeconds)) } while !Task.isCancelled && !PhoneKeyLive.still(live, instance: instance, for: PhoneFrameMotion.pushSeconds)
                if !Task.isCancelled { rested &+= 1; moving = false }
            }
    }
}
