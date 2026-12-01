import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

/// `own`: the foot. The field across the app's own width (the bar's width), ending at the app's box end. The field's key (Compose, Settings)
/// is NOT drawn here (unit K3.1: drawn by this row's overlay into the column strip, past the bar's box, it took no finger, 0 of 10): the column's
/// layer draws it at this row's place (PhoneColumnRowKey.swift), its top at the row's top, so its circle stays level with the field.
struct PhoneOwnFoot: View {
    let keys: PhoneKeySet
    let edge: HorizontalEdge
    @State private var served: CGRect = .zero   // the foot box this row served last (it takes back only its own)
    /// RULING G5 (unit D3 round 4; the lead's s159 and s161, the hinge opened on the search results with the keyboard up: the app hung in one
    /// layout pass, PhoneOwnFoot.body again and again): the frame's facts the lift reads, as this row last TOOK them. The row's own box is
    /// written by its layout (setFootBox below) and was read back by this body in the same pass (raisedShift), and its height depends on that
    /// read (the lift's padding). Now the body reads this copy, taken on the next turn of the main queue (`.task(id:)`) and only when a length
    /// moved by more than half a point (FootFacts.now), so no write of the box is read in the pass that wrote it.
    @State private var seen = FootFacts()
    /// UNIT SC2g (the lead's ruling of 29 Nov; F2.1's promise, FL831): a keyboard laid under this foot, read by the frame in the layout that lays
    /// the keyboard's inset (PhoneFootKeyboard, F6), so the row's 0 comes in that same layout; the notice's re-run of F2.1 is gone.
    @Environment(\.phoneFootKeyboard) private var keyboardLaid
    /// How often a foot's body ran since launch (served `foot_body_runs`): a runaway shows before it hangs.
    @MainActor static var bodyRuns = 0

    /// The part's tools drawn in place of the field (PhoneKeySlot.footTool), if any.
    private var tools: [PhoneKey] { keys.keys(in: .footTool) }
    /// Raised 8 above the keyboard: the typing field while it holds the keyboard, and a tools bar whenever the keyboard is up (drawing D3).
    /// N3 (the lead's ruling of 26 Nov): also while the row's own field holds the focus, whatever the screen's flag says at that turn.
    private var raised: Bool { keys.findRaised || (!tools.isEmpty && keyboardLaid) || fieldHoldsFocus }

    /// duo.css `.fld.dfld{bottom:30px}`: the bar keeps the field's 54 above the safe edge and the row stands 30 from the screen's bottom;
    /// `.kbup .fld.dfld{bottom:8px;right:8px}`: with the keyboard up, 8 above it (the frame's lift) and 8 from the column's side.
    /// The keyboard up, the field not raised: the row is under the keyboard and NOT DRAWN (real closed Duo, 20 Nov: a microphone through it).
    private var underKeyboard: Bool { keyboardLaid && !raised }

    /// Raised, the row's bottom stands duoFieldRaisedBottom above the keyboard's top wherever the holder ends (the lead, the real closed Duo of
    /// c9fd49eb4: the tools' squares 17 to 22 above the drawn 361, the holder ending ABOVE the keyboard, where the lift, which only moves up, read
    /// 0): the shift is the keyboard's top less the holder's bottom less the 8, up or down.
    private var raisedShift: CGFloat {
        let s = seen   // G5: the facts as taken on an earlier turn, never the box this pass is writing
        let raw = s.keyboardHeight > 0 && s.hostBottom > 0 ? (s.keyboardTop - s.footBox.maxY) / max(s.scale, 0.01) - PhoneMetrics.duoFieldRaisedBottom
                                                             : -(s.footLift + PhoneMetrics.duoFieldRaisedBottom)
        // N6.2 (unit N6): THE LIFT IS BOUNDED BY THE SCREEN. The bar (its own height and the lift's padding) is never higher than the room from the
        // frame's top to the screen's bottom: the device's height from the keyboard's notice (the window's, never a layout measure of ours) less the
        // bar's own height (the frame's metrics). No box the lift moves is read here
        let room = s.device > 0 ? s.device / max(s.scale, 0.01) - PhoneFramePaneFoot.barHeight(keys) : CGFloat.infinity
        let lift = max(raw, -room)
        if lift != raw, PhoneFrameState.footLiftCutLast != raw { PhoneFrameState.footLiftCutLast = raw; PhoneFrameState.footLiftBounded &+= 1 }
        return lift
    }

    /// The field holds the keyboard by its own report (PhoneFootFindField's FocusState, PhoneFrameState.findFocus), whatever the screen's flag says.
    private var fieldHoldsFocus: Bool { PhoneFrameState.shared.findFocus.map { $0.surface == keys.surface && $0.focus } ?? false }

    /// The row's drop from the screen's bottom for the arrangement (PhoneMetrics.duoFootDrop(for:)).
    private var drop: CGFloat { PhoneMetrics.duoFootDrop(for: PhoneFrameState.shared.context) }

    var body: some View {
        let _ = Self.bodyRuns += 1
        let _ = { if underKeyboard && fieldHoldsFocus { PhoneFrameState.footHiddenFocused &+= 1 } }()   // N3.3: a focused field hidden by its foot
        row
            .opacity(underKeyboard ? 0 : 1).allowsHitTesting(PhoneTouchRecord.open("foot-under-keyboard", !underKeyboard)).accessibilityHidden(underKeyboard)
            .offset(y: raised ? raisedShift : 0)
            // the row where it is DRAWN (footDrawn: the column's last key and the undo capsule stand above it); the lift reads the holder below
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.setFootDrawn($0) }
            .onDisappear { PhoneFrameState.shared.setFootDrawn(.zero) }
            // the opened half (the lead's pair hinge-x5): the bar's own box ends where the closed screen's does, so the page's edge effect and
            // the ground's top stand at the closed place ("EUR per unit)." whole): the box shorter by what the drop is less, the row unmoved
            // raised, the box holds the offers' line over the field as the pane's does (the lead, s18: the notice cut by the chips; the box held the
            // field's 54 alone, so the list ran on under the chips): PhoneFramePaneFoot.barHeight, one rule for both Duos
            .phoneDrawnBottom(height: raised ? PhoneFramePaneFoot.barHeight(keys) : PhoneMetrics.duoFieldHeight - (PhoneMetrics.duoFootDrop - drop), raised: raised, drop: drop)
            // THE BAR'S BOX REACHES THE ROW IT LIFTS (the lead's served read, s16: the bar left at the screen's foot, 590, the field drawn lifted to
            // 312; the bar's host takes no touch outside its own box, so two taps on the token's cross never arrived): raised, the box grows up by
            // the lift, its bottom unmoved (the lift reads that bottom only, so it does not feed itself)
            .padding(.top, raised ? max(0, -raisedShift) : 0)
            // RULING F1.2 (the lead, unit D3 round 2; session s108: keyboard_top 405, foot_y 381, foot_h 24, content_h 381): the row UNDER the
            // keyboard is not drawn, so it takes NO room above the keyboard: its holder has no height there (the box above stays laid inside it,
            // bottom aligned, unmoved and unseen) and the page reaches the keyboard's top; the keyboard down or the row raised, the box as before
            .frame(height: underKeyboard ? 0 : nil, alignment: .bottom)
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.setFootBox($0); served = $0 }
            .onDisappear { PhoneFrameState.shared.clearFootBox(if: served) }   // no row drawn, no row served (its own box only)
            // G5: the facts taken after the pass, when one moved by more than half a point (the id compares them so)
            .task(id: FootFacts.now()) { seen = FootFacts.now(); PhoneFrameState.footSeenTakes &+= 1 }   // N3.5: the takes, served
            // N3.5: THE HOST'S BOTTOM, measured on a view of no height laid at the bottom of the bar's host OUTSIDE everything the lift pads or
            // moves (attached after the padding, the offset and the zero height): the safe area bar keeps its bottom where it is whatever the
            // row's height, so this view's box is the same with the lift at 0 and at any value; the lift reads it and the keyboard, nothing else
            .background(alignment: .bottom) {
                Color.clear.frame(height: 0)
                    .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).maxY } action: { PhoneFrameState.shared.setFootHost($0) }
                    .onDisappear { PhoneFrameState.shared.setFootHost(0) }
            }
    }

    private var row: some View {
        Group {
            if !tools.isEmpty {   // the part's tools in the field's own box (D3, D4)
                PhoneFootTools(tools: tools)
            } else if let field = keys.field, let find = keys.find {   // the typing form, as on the phone's foot
                PhoneFootFindField(surface: keys.surface, field: field, find: find, mic: keys.fieldAccessory, sign: keys.fieldSign, foot: false)
            } else if let field = keys.field {
                PhoneFootField(field: field, mic: keys.fieldAccessory, sign: keys.fieldSign, foot: false)
            } else {
                Color.clear.frame(height: PhoneMetrics.duoFieldHeight)
            }
        }
        .phoneReplySource(keys.field?.id ?? "")   // the closed Duo's field row is the reply card's source whatever draws in it (lead, m8: 0 there)
        .padding(edge == .trailing ? .leading : .trailing, PhoneMetrics.duoFieldOuter)   // the Duo's own field rule, not the phone foot's 10
        .padding(edge.phoneEdgeSet, raised ? PhoneMetrics.duoFieldRaisedInner : PhoneMetrics.duoFieldInner)
        // THE FIELD'S OWN GROUND (the lead, dev-ed28b5cac beside another app: a list row read through the field's glass; the owner): the row stands on the page's own opaque ground across its band, wherever the foot's ground below ends
        .background { if keys.field != nil || !tools.isEmpty { PhoneFrameGrounds.ground(for: keys.surface).color } }
        // unit K3.1: no key overlay here any more; the field key is the column layer's (PhoneColumnRowKey.swift)
    }
}

/// G5 (unit D3 round 4): the frame's facts PhoneOwnFoot's lift reads, compared at half a point. The names are the frame's own
/// (PhoneFrameState), so the lift's rule reads the same words; `footLift` is the frame's rule over these same facts.
struct FootFacts: Equatable {
    var keyboardHeight: CGFloat = 0
    var keyboardTop: CGFloat = 0
    /// N3.5: the bar's host's bottom (global points), the outside measure; never a box the lift pads or moves.
    var hostBottom: CGFloat = 0
    var scale: CGFloat = 1
    /// N6.2: the device's height (the keyboard notice's, the window's), the screen the lift is bounded by; 0 before the first notice: no bound.
    var device: CGFloat = 0
    /// The lift's rule reads the host's bottom by the frame's word (`footBox.maxY`): a box of no size at that bottom.
    var footBox: CGRect { CGRect(x: 0, y: hostBottom, width: 0, height: 0) }
    var footLift: CGFloat { keyboardHeight > 0 && footBox.maxY > keyboardTop ? footBox.maxY - keyboardTop : 0 }

    /// The frame's facts now, each length on the half point grid: a change under half a point is no change.
    @MainActor static func now() -> FootFacts {
        let s = PhoneFrameState.shared
        let half = { (v: CGFloat) in (v * 2).rounded() / 2 }
        // N6.2: a host's bottom BELOW the device's height is the bar's own overflow, never a fact the lift may use: bounded by the device's height
        let facts = FootFacts(keyboardHeight: half(s.keyboardHeight), keyboardTop: half(s.keyboardTop),
                              hostBottom: half(s.deviceHeight > 0 ? min(s.footHost, s.deviceHeight) : s.footHost), scale: s.scale, device: half(s.deviceHeight))
        if facts != PhoneFrameState.footLiftLast { PhoneFrameState.footLiftLast = facts; PhoneFrameState.footLiftInputs &+= 1 }   // N3.5: served
        return facts
    }
}
