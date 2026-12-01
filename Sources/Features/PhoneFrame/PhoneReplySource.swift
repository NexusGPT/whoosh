import SwiftUI

extension View {
    /// The reply field of the open mail (its id names the open mail's surface): its global frame is where the reply's card starts and ends
    /// (PhoneFrameState.replySource, PhoneStackCover).
    func phoneReplySource(_ fieldId: String) -> some View {
        onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { box in
            if fieldId.hasPrefix(ThreadPhoneState.overlayId + "."), box.height > 0, PhoneFrameState.shared.replySource != box { PhoneFrameState.shared.setReplySource(box) }   // SC2e: a box the frame holds is not sent again
        }
    }

    /// The reply field's words (the open mail's field): where they stand and what they say (served `reply_words_y`).
    func phoneReplyWords(_ fieldId: String, _ words: String) -> some View {
        onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { box in
            if fieldId.hasPrefix(ThreadPhoneState.overlayId + "."), box.height > 0 { PhoneFrameState.shared.setReplyWords(box, words) }
        }
    }

    /// THE REPLY PART'S HOOK, on its body's placeholder (its first line of words): the frame keeps where it stands (served `reply_body_words_y`).
    /// It is the reply's only hint on every picture of the opening (the lead's ruling, film motion-q6): nothing hides it, nothing travels to it.
    func phoneReplyBodyWords() -> some View {
        modifier(PhoneReplyBodyWords())
    }
}

private struct PhoneReplyBodyWords: ViewModifier {
    func body(content: Content) -> some View {
        content
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneFrameState.shared.setReplyBodyWords($0) }
    }
}
