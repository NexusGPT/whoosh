import SwiftUI

/// Screen 40's head: Cancel at the left, "Draft kept" at the right once the core holds a draft of the message, and the title under them, the
/// Mac's word for the kind of message (a new one, a reply). Send is not here: it stands at the foot row, beside the keyboard (the drawing).
/// On the Duo (`inColumn`, rule K3 of unit D4) Cancel is the frame's column key: the head is the title with "Draft kept" at its right end (drawing
/// iphone-duo-newmessage-r1 `dhead`, the reply's pane head, ReplyPhoneScreen.swift:69).
struct ComposerPhoneTop: View {
    let state: ComposerPhoneState
    var inColumn = false
    var onCancel: () -> Void

    var body: some View {
        let cm = state.model
        if inColumn { ComposerPhonePaneHead(title: ComposerWords.title(cm.kind), kept: state.draftKept) } else {
        VStack(alignment: .leading, spacing: 0) {
            PhoneTopLine(surface: ComposerPhoneIds.surface,
                         left: PhoneTopAct(id: ComposerPhoneIds.cancel, word: "Cancel", action: { if !cm.isCounting { onCancel() } }),
                         note: state.draftKept ? PhoneTopNote(id: ComposerPhoneIds.kept, words: "Draft kept") : nil)      // the frame's top line holds its own edge (`topLead` 16, the reply's), no extra gap here
            PhoneTitleLine(title: ComposerWords.title(cm.kind))
        }
        }
    }
}

/// The page's head on the Duo: the title at the left and "Draft kept" at the right on one baseline, on the frame's one head rule (`PhoneHead.of`: the
/// closed Duo's `.dhead`, the opened Duo's pane), reported to the frame as every head is (`setHead`, `head_*` on the state row). No number typed here.
struct ComposerPhonePaneHead: View {
    let title: String
    let kept: Bool
    @Environment(\.phoneFrame) private var frame
    @Environment(\.phonePane) private var pane
    @Environment(\.phonePageSurface) private var surface
    @State private var instance = PhoneFrameState.keyInstance()   // this head's own entry in `head_*` (per drawing)

    var body: some View {
        let head = PhoneHead.of(frame, pane: pane)
        HStack(alignment: .firstTextBaseline, spacing: WhooshSpacing.s8) {
            Text(title).phoneText(head.title).foregroundStyle(WhooshPalette.label).lineLimit(1).accessibilityAddTraits(.isHeader)
                .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.setHead(title: $0, instance: instance) }
            Spacer(minLength: 0)
            if kept {
                Text(Words.text("Draft kept")).phoneText(head.small).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
                    .whooshAx(ComposerPhoneIds.kept).transition(.opacity)
            }
        }
        .padding(head.insets)
        .frame(maxWidth: .infinity, minHeight: head.least, alignment: .topLeading)
        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.setHead(block: $0, size: head.title.size, instance: instance) }
        .onAppear { PhoneFrameState.shared.headAppeared(instance, surface: surface) }
        .onDisappear { PhoneFrameState.shared.headGone(instance) }
    }
}
