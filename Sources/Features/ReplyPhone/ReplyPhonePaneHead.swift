import SwiftUI

/// The reply's head in the closed Duo's column mode: the title at the left and a note at the right ("Draft kept", "Listening"), on the frame's one head rule
/// (`PhoneHead.of`: the board's `.dhead`, title 30 on 1.15, pads 44 (E1.1, the Duo's top air) / 14 / 4 / 18, at least 84, the small line 14). It reports its block and its title to the frame
/// (`setHead`), which serves them on the state row (`head_y`, `head_title_y`). The numbers are the rule's, none is typed here.
struct ReplyPhonePaneHead<Note: View>: View {
    @Environment(\.phoneFrame) private var frame
    @Environment(\.phonePane) private var pane
    @ViewBuilder var note: (PhoneHead) -> Note
    // lead, 21 Nov: the frame serves the head PER DRAWING since root 4d692b115 (setHead takes the drawing's own entry); this head names
    // itself as PhoneTitleLine does (compile probe38: "missing argument for parameter 'instance' in call", twice)
    @State private var instance = PhoneFrameState.keyInstance()
    /// This head's OWN title and block tops: `title_in_head` is their difference, written from the one head, so another head still on screen (the page under the dictation, the dictation
    /// under the page) can never be the last writer of half of it.
    @State private var tops = HeadTops()

    var body: some View {
        let head = PhoneHead.of(frame, pane: pane)
        HStack(alignment: .firstTextBaseline, spacing: WhooshSpacing.s8) {
            Text(ReplyPhoneWords.title).phoneText(head.title).foregroundStyle(WhooshPalette.label).lineLimit(1).accessibilityAddTraits(.isHeader)
                .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.setHead(title: $0, instance: instance); ReplyPhoneState.shared.titleY = $0.minY; ReplyPhoneState.shared.dictationTitleY = $0.minY; tops.title = $0.minY; ReplyPhoneState.shared.titleInHead = tops.title - tops.block }
            Spacer(minLength: 0)
            note(head)
        }
        .padding(head.insets)
        .frame(maxWidth: .infinity, minHeight: head.least, alignment: .topLeading)
        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.setHead(block: $0, size: head.title.size, instance: instance); ReplyPhoneState.shared.headY = $0.minY; tops.block = $0.minY; ReplyPhoneState.shared.titleInHead = tops.title - tops.block }
        .onAppear { PhoneFrameState.shared.headAppeared(instance) }
        .onDisappear { PhoneFrameState.shared.headGone(instance) }
    }
}

/// One head's two tops (a reference box, never read by a layout).
private final class HeadTops { var title: CGFloat = 0; var block: CGFloat = 0 }
