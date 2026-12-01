import SwiftUI

/// THE ONE UNDO CAPSULE, drawn by the frame (lead, 20 Nov: "the capsule shows in the half where the act was taken, 44 from that half's sides,
/// 12 above its foot: a swipe in the list shows it in the list's half; Done on the open mail shows it in the mail's half"; no two screens each
/// hosting their own capsule from one undo state). The undo state and its timing stay the inbox's: it registers itself once as the source
/// (`PhoneRegistry.setUndoSource`), and the frame draws `PhoneCapsule(source:)` ONCE: over the app's own box on the phone and the closed Duo,
/// over the pane the act named on the opened Duo (`PhonePanes.noteAct`, frozen when the note appears).
/// The frame draws nothing until a source is registered; a part that registers draws no capsule of its own (framelook FL83). The inbox
/// registered in its f38062b16 (InboxPhoneRegistration.swift), the commit that removed its own capsule.
struct PhoneUndoNote: Equatable {
    let verb: String
    let sender: String
    let at: Date
    /// Its undo window (UndoCountdown); the inbox's acts keep the default, a send gives its own.
    var seconds: Int = WhooshConstants.UNDO_SEND_DEFAULT_S
    /// The source's WHOLE sentence from the catalogue, when it has one ("Sending to %@", the Mac's words: the lead, 20 Nov, "the Mac keeps the
    /// words"): drawn in place of "<verb> · <sender>". nil: the verb and the sender as before (the inbox's acts).
    var sentence: String? = nil
}

/// The one undo state the frame's capsule shows: the last act that can be undone (or a refusal in words), its Undo, its end, its OK.
@MainActor
protocol PhoneUndoSource: AnyObject {
    var undoNote: PhoneUndoNote? { get }
    var undoFailure: String? { get }
    func undoLastAct()
    func expireUndoNote()
    func clearUndoFailure()
    /// The FINISHED beat's sentence once the window has ended ("Sent", "Scheduled for …"; the Mac's foot shows it in the same bar before the
    /// composer closes): the capsule draws its finished form. nil by default (the inbox's and the reply's sources do not change).
    var undoDone: String? { get }
}

extension PhoneUndoSource {
    var undoDone: String? { nil }
}

/// The frame's one host for the capsule, laid over one box: `pane` nil is the app's own box (drawn only when the arrangement has no panes),
/// else the pane of that name (drawn only when the act was taken there). Bottom: 12 above the frame's foot box; sides: 44 (PhoneCapsule).
struct PhoneUndoHost: View {
    let pane: String?
    @State private var bottom: CGFloat = 0
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        let panes = PhonePanes.shared
        let source = PhoneRegistry.undoSource
        let here = pane == nil ? panes.boxes.isEmpty : panes.undoPane == pane
        let up = source.map { $0.undoNote != nil || $0.undoFailure != nil || $0.undoDone != nil } ?? false
        ZStack(alignment: .bottom) {
            Color.clear
            if let source, here, up {
                PhoneCapsule(source: source).environment(\.phonePane, pane)   // an overlay does not inherit its pane's environment
                    .transition(reduceMotion ? .opacity : .offset(y: WhooshMotion.undoRise).combined(with: .opacity))
                    .padding(.bottom, room)
            }
        }
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: up)
        .allowsHitTesting(PhoneTouchRecord.open("undo-down", source != nil && here && up))
        .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).maxY } action: { bottom = $0 }
    }

    /// 12 above the foot's top when it stands under this box (drawing 15), else 12 above the box's bottom. The foot's top is the drawn row
    /// (PhoneFrameState.footTop), never the closed Duo's holder (21 Nov: 4 low on the device).
    private var room: CGFloat {
        let foot = PhoneFrameState.shared.footTop
        guard foot.height > 0, foot.minY < bottom else { return WhooshSpacing.s12 }
        return bottom - foot.minY + WhooshSpacing.s12
    }
}
