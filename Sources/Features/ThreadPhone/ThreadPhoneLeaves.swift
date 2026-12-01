import SwiftUI

/// UNIT R2.3 (the lead's order of 29 Nov 2026 01:14; the owner's phone, build fc9ff6459: one tap on Reply on the opened Duo ran the mail's page
/// body 9 times in one turn): two reads leave the open mail's page body for small leaves, each running the page's own content in ITS body, so
/// the value is tracked there and a change of it runs the leaf, never the page (nor its conversation).

/// The message the open reply answers (the Mac's quick reply's own `replyMessageId`, while the reply is open), read here and handed to the
/// content: the fold strips mark it on its row. The reply's open and close no longer run the page.
struct ThreadAnswerReader<Content: View>: View {
    @ViewBuilder let content: (String?) -> Content

    var body: some View {
        content(QuickReplyModel.shared.isOpen ? QuickReplyModel.shared.replyMessageId : nil)
    }
}

/// The reply's cover settling (ThreadCardFocus.coverMoves: the cover opening or closing, or the keyboard up): the content's onChange is run
/// here, so the cover's moves run this leaf, never the page. The page hands its own revealCards; its guard is unchanged.
struct ThreadCoverWatch<Content: View>: View {
    @ViewBuilder let content: () -> Content

    var body: some View {
        content().allowsHitTesting(false).accessibilityHidden(true)
    }
}
